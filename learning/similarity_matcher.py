"""
相似度匹配 - 计算问题之间的相似度
"""

import re
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import jieba


class SimilarityMatcher:
    """相似度匹配器"""

    def __init__(self):
        self.vectorizer = TfidfVectorizer(tokenizer=self._tokenize_zh, max_features=1000)
        self._init_jieba()

    def _init_jieba(self):
        """初始化jieba分词"""
        # 添加业务相关的自定义词汇
        business_words = [
            '在线时长', '付费金额', '用户活跃', '用户留存', '用户转化',
            '手游用户', '竞品业务', '号码包', '抽样', '全量用户',
            'suserid', 'sgamecode', 'ionlinetime', 'vplayerid', 'gplayerid'
        ]
        for word in business_words:
            jieba.add_word(word)

    def _tokenize_zh(self, text: str) -> List[str]:
        """中文分词"""
        if not text:
            return []
        return list(jieba.cut(text))

    def _preprocess_question(self, question: str) -> str:
        """预处理问题文本"""
        # 移除标点符号
        question = re.sub(r'[^\w\s]', ' ', question)
        # 转换为小写
        question = question.lower()
        return question

    def find_similar(self, new_question: str, knowledge_items: List[Dict[str, Any]], top_k: int = 3) -> List[
        Dict[str, Any]]:
        """查找相似的问题和解决方案"""
        if not knowledge_items:
            return []

        # 过滤出包含 question 字段的知识项（兼容新格式）
        valid_items = [item for item in knowledge_items 
                      if isinstance(item, dict) and 'question' in item]
        
        if not valid_items:
            return []

        # 预处理所有问题
        questions = [item['question'] for item in valid_items]
        processed_questions = [self._preprocess_question(q) for q in questions]
        processed_new_question = self._preprocess_question(new_question)

        # 构建TF-IDF矩阵
        try:
            all_questions = processed_questions + [processed_new_question]
            tfidf_matrix = self.vectorizer.fit_transform(all_questions)

            # 计算相似度
            new_question_vector = tfidf_matrix[-1]
            knowledge_vectors = tfidf_matrix[:-1]

            similarities = cosine_similarity(new_question_vector, knowledge_vectors).flatten()

            # 按相似度排序并返回top_k
            similar_indices = similarities.argsort()[::-1][:top_k]
            similar_items = [valid_items[i] for i in similar_indices if similarities[i] > 0.1]

            # 增加使用计数
            for item in similar_items:
                if 'usage_count' in item:
                    item['usage_count'] += 1

            return similar_items

        except Exception as e:
            print(f"相似度计算错误: {e}")
            # 如果TF-IDF失败，使用简单的关键词匹配
            return self._fallback_similarity(new_question, knowledge_items, top_k)

    def _fallback_similarity(self, new_question: str, knowledge_items: List[Dict[str, Any]], top_k: int) -> List[
        Dict[str, Any]]:
        """备用的简单相似度计算"""
        new_question_lower = new_question.lower()

        # 过滤出包含 question 字段的知识项
        valid_items = [item for item in knowledge_items 
                      if isinstance(item, dict) and 'question' in item]
        
        scored_items = []
        for item in valid_items:
            question = item['question'].lower()
            score = 0

            # 计算共同词汇
            new_words = set(self._tokenize_zh(new_question_lower))
            item_words = set(self._tokenize_zh(question))
            common_words = new_words.intersection(item_words)

            if common_words:
                score = len(common_words) / len(new_words.union(item_words))

            # 业务关键词加分
            business_keywords = ['统计', '查询', '提取', '计算', '用户', '在线', '付费']
            for keyword in business_keywords:
                if keyword in new_question_lower and keyword in question:
                    score += 0.1

            scored_items.append((score, item))

        # 按分数排序
        scored_items.sort(key=lambda x: x[0], reverse=True)
        return [item for score, item in scored_items if score > 0][:top_k]

    def find_similar_by_pattern(self, new_question: str, knowledge_items: List[Dict[str, Any]],
                                pattern_type: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """根据特定模式查找相似问题"""
        filtered_items = []

        for item in knowledge_items:
            if not isinstance(item, dict) or 'patterns' not in item:
                continue
            patterns = item.get('patterns', {})
            if isinstance(patterns, dict) and patterns.get('question_type') == pattern_type:
                filtered_items.append(item)

        return self.find_similar(new_question, filtered_items, top_k)